import math

import torch.nn as nn

# This class contains the definition of the admissible block layers that constitute the search space.
class Block:
    def __init__(self,
                 input_channels=1,
                 n_filters=None,
                 kernel_size=None,
                 activation="relu",
                 is_pool=False,
                 pool_size=2,
                 pool_stride=2,
                 is_dropout=False,
                 stride=1,
                 nas_saver_name="NAS_logger"):

        # Conv Layer parameters
        self.input_channels = input_channels
        self.n_filters = n_filters
        self.kernel_size = kernel_size
        self.stride = stride

        # Activation after convolution
        self.activation = activation

        # Pooling layer parameters
        self.is_pool = is_pool
        self.pool_size = pool_size
        self.pool_stride = pool_stride

        # Dropout layer parameters
        self.is_dropout = is_dropout

        # Log file name
        self.nas_saver_name = nas_saver_name

    # Utility function used to select the non-linearity function
    def select_nl(self):
        if self.activation == "relu":
            return nn.ReLU()
        if self.activation == "relu6":
            return nn.ReLU6()
        if self.activation == "silu":
            return nn.SiLU()
        if self.activation == "hard_sigmoid":
            return nn.Hardsigmoid()
        return -1

    # Utility function that saves on the <nas_saver_name>.txt file the description of the block.
    def dump(self):
        nas_logger = open(self.nas_saver_name+'.txt', 'a')
        nas_logger.write(" Block:"
                         " self.n_filters = " + str(self.n_filters) +
                         " self.kernel_size = " + str(self.kernel_size) +
                         " self.activation = " + str(self.activation) +
                         " self.is_pool = " + str(self.is_pool) +
                         " self.pool_size = " + str(self.pool_size) +
                         " self.pool_stride = " + str(self.pool_stride) +
                         " self.stride = " + str(self.stride) +
                         " self.is_dropout = " + str(self.is_dropout) +"\n")
        nas_logger.close()

    # This function instantiates the block of layers in torch using the information stored in the class fields
    def inst_torch(self):
        layers = []
        pad_h = 0
        pad_w = math.ceil(self.kernel_size[1] - 1) // 2
        layers.append(nn.Conv2d(in_channels=self.input_channels, out_channels=self.n_filters, kernel_size=self.kernel_size, stride=self.stride, padding=(pad_h, pad_w)))
        layers.append(self.select_nl())
        if self.is_dropout:
            layers.append(nn.Dropout(0.2))
        if self.is_pool:
            layers.append(nn.MaxPool2d(kernel_size=self.pool_size, stride=self.pool_stride))
        self.torch_layers = layers
        return layers

    # Forward function defines the interconnection between torch layers.
    def forward(self, input_data):
        self.inst_torch()
        bl = nn.Sequential(*self.torch_layers)
        bl.eval()
        input_data = bl(input_data)
        return input_data